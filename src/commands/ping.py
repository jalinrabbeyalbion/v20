from discord import Interaction

async def ping_command(interaction: Interaction):
    await interaction.response.send_message('Pong!')
