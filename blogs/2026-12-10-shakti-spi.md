# Debugging SPI on Shakti

ok so for context i am currently working on the Shakti microprocessor, an open source RISC-V processor developed at RISE Lab in IIT Madras. While writing the SPI driver for it in Zephyr, i ran into a few issues while and ended up going through debugging hell, which was pretty fun honestly, so i thought i would write a short blog talking about the bugs i faced and how i went about solving them

first, a bit about SPI

A typical SPI connection has `4` lines: you have your clock, driven by the master and used to "run the protocol", then you have MOSI (master out slave in) and MISO (master in slave out), the lines you use to send and receive data. Finally you have CS (chip select), which the master pulls low to select the slave it wants to talk to

The cool thing about SPI is that it is full-duplex, which basically means data can flow in both directions at the same time. As the master shifts a bit out on MOSI, it also receives a bit from the slave on MISO. For `8`-bit transfers, after `8` clock pulses both sides have exchanged a byte

SPI has `4` modes depending on whether the clock idles high or low and which clock edge is used to sample data. These are selected through CPOL and CPHA, and both devices need to agree on the mode.

Now a CPU is usually a lot faster than the SPI clock. Say if the CPU runs at `40` MHz and SPI runs at `1` MHz, the cpu cannot just write a byte and assume it has already been sent. It needs to check the peripheral's status before reading or writing more data. This can be done by polling status flags or using interrupts to get notified when something needs attention

A FIFO queue helps here by acting as a buffer between the CPU and the shift register. Instead of the cpu having to supply every single byte exactly when the shift register needs it, it can queue all the data to be sent in the transmission side FIFO and on the receive side, incoming data is collected in the receive FIFO until the cpu reads it

So a basic SPI sequence would look like this:

1. setup the control registers, choosing the mode, clock speed etc.
2. select the slave by driving CS low
3. start transferring bits with the help of FIFO
4. wait for the transfer to finish
5. release CS once the complete command is finished

coming back to Shakti, its SSPI has a receive FIFO with a depth of `32` entries, each one able to hold a byte, so thats `32 * 8 = 256 bits`

To tell the controller how much data to shift, you program `SPITOTALBITSTX` and `SPITOTALBITSRX` in the control register and according to the SoC register manual, these fields are both `8` bits wide and accept values from `0` to `255`

But this is where the problem starts, to receive `32` complete bytes, you need `256` clock pulses but the largest receive length you can ask for is `255` bits you can receive `31` full bytes and `7` bits of the last byte but you cannot ask for a final clock pulse in the same stream

Hence, the FIFO has space for `256` bits but the length field has a max of `255` one bit less

<figure>
  <a href="assets/shakti-spi/control-register.png"><img src="assets/shakti-spi/control-register.png" alt="SPICOMMCONTROL register layout and the 0 to 255 ranges of the receive and transmit length fields" loading="lazy" width="1020"></a>
</figure>

At first this looks like it should mean the FIFO will never becomes full, the register manual says `SPIRXFULL` is set when the receive FIFO gets `32` entries, but on hardware `SPIRXFULL` does assert and when i did a MOSI-MISO loopback test, the controller appeared to count the final partial byte as a complete FIFO entry. So it reported `32` entries, except the last byte had not received its final clock pulse and hence the returned data did not match what was I sent

Even though the flag says full, that does not mean we have received `32` complete bytes

If we set `SPITOTALBITSRX` to `128` complete `16` bytes are received and `SPIRXHALF` is asserted correctly

<figure>
  <a href="assets/shakti-spi/fifo-status.png"><img src="assets/shakti-spi/fifo-status.png" alt="SPIFIFOSTATUS register: RX full at 32 entries and RX half at 16 entries" loading="lazy" width="1020"></a>
</figure>

For a normal byte oriented transfer `31` bytes is therefore the biggest complete byte chunk which can fit within the limit, and since `32` bytes needs `256` bits the only way to send is to split larger transfers into smaller transfers

However, splitting into separate transfers we run into another problem, when reading, you first send the command, then the address, and then clock the data back to the receiver FIFO, the thing is during this process the flash expects CS to stay low throughout that entire sequence

Even if one flash command need multiple transfers, the flash still expects them to happen in one continuous CS assertion

In the Shakti SSPI, I tested hardware CS automatically releases when a controller transfer ends, so if i split a flash command into two transfers CS goes high between the transfers

During a transfer a CS rising edge might sometimes means the command is over. When a second transfer starts it does not just continue from where the first transfer left off

The CS pulse between the two operations breaks multiple commands I tested

Hence, we need smaller chunks because of the field length limit, but every new transfer gives the hardware chip select another opportunity to go high and hence end the flash command. Bit of a dilemma

An interesting workaround was to drive the flash's chip select through a separate external GPIO. Pull it low before starting the command and then keep it low while the controller runs all of the transfers and then pull it high when the whole command has finished

With CS held low across the separate transfers the flash returns the correct data

So the final approach was to update transfers to be `16` byte long at a time, which is within the length limit, split larger ones into separate chunks, and keep GPIO CS asserted across those chunks manually through an external GPIO

Using half FIFOs per transfer also allows us to work towards an interrupt based SPI driver, using the `SPIRXHALF` as a trigger for an interrupt

<figure>
  <a href="assets/shakti-spi/interrupt-register.png"><img src="assets/shakti-spi/interrupt-register.png" alt="SPIINTREN register with receive full and receive half interrupt-enable bits" loading="lazy" width="1020"></a>
</figure>

Anyway, that was my little blog Shakti SPI debugging, took me quite some time but was fun nevertheless
